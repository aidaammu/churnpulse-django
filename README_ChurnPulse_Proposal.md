# ChurnPulse AI -- Customer Attrition Intelligence

> **Next-Gen Predictive Analytics Platform**\
> Transforming raw customer data into actionable retention strategies
> using machine learning and interactive risk explanations.

## Project Overview

Customer attrition is a major risk to profitability in
subscription-based services. Traditional reporting systems often
identify lost revenue only after customers have already left.
**ChurnPulse AI** addresses this problem through an end-to-end
predictive analytics platform that analyses customer information,
predicts churn likelihood, explains the factors influencing each
prediction, and supports proactive retention decisions.

The project uses the **Telco Customer Churn dataset** and a **Random
Forest Classifier** to estimate customer churn probability. It combines
data cleaning, feature encoding, model training and evaluation with an
interactive dashboard, What-If simulations, and automated retention
action plans.

## Problem Statement

Businesses commonly face four challenges when trying to retain
customers:

-   **Reactive retention:** Retention efforts may begin only after a
    customer requests cancellation.
-   **Black-box predictions:** Basic machine learning scripts may
    provide risk scores without explaining why a customer is at risk.
-   **Data inconsistency and imbalance:** Missing or incorrectly
    formatted numerical values and imbalanced classes can affect model
    quality and evaluation.
-   **Static evaluation:** Static reports and confusion matrices do not
    provide managers with an interactive way to explore possible
    retention actions.

## Proposed Solution

ChurnPulse AI provides the following capabilities:

-   **Predictive Risk Scoring:** Evaluates customer account information
    to identify customers at risk of churn before they leave.
-   **Feature Impact Inspector:** Highlights the main factors
    contributing to an individual customer's churn risk, such as
    contract type, tenure, and monthly charges.
-   **Automated Cleaning Pipeline:** Converts numerical fields, handles
    missing values using median imputation, and prepares data for model
    training.
-   **Interactive Retention Dashboard:** Presents churn information and
    allows users to explore possible risk-mitigation scenarios.

## Objectives

-   Ingest and prepare customer data from the Telco Customer Churn
    dataset.
-   Clean numerical data and handle missing values.
-   Encode categorical customer features and standardise numerical
    values.
-   Train a Random Forest model to predict customer churn.
-   Evaluate model performance using outputs including a confusion
    matrix.
-   Explain important factors associated with churn predictions.
-   Support retention decisions using interactive What-If simulations
    and automated action plans.

## Key Features

### Data Cleaning and Normalization

Converts fields such as total charges into numeric values using
coercion, handles missing values through median imputation, and applies
Scikit-learn's `StandardScaler` to standardise numerical features.

### Multi-Feature Label Encoding

Uses `LabelEncoder` to convert categorical customer information into
numerical representations. The proposal describes encoding 16
categorical customer dimensions, including contract type, payment
method, technical support, and internet service.

### Random Forest Classification

Uses an ensemble of decision trees to predict customer churn
probabilities. The proposed workflow uses an 80/20 training and testing
split.

### Dynamic What-If Simulator

Provides interactive controls to change customer conditions, such as
monthly charges or contract terms, and observe how the predicted churn
probability changes.

### Automated Action Engine

Generates targeted retention suggestions when a customer's churn
probability exceeds a configurable threshold. The proposal gives an
example threshold of **greater than 70%** and an example retention offer
of a **10% fibre discount**.

### REST API and Batch Pipeline

The advanced proposal includes Flask/FastAPI endpoints for batch CSV
scoring, allowing external CRM systems to consume churn scores
programmatically.

## System Architecture and Workflow

1.  **Data Ingestion** -- Load customer records from the Telco CSV
    dataset using Pandas.
2.  **Preprocessing** -- Clean the data, handle missing values, encode
    categorical features, and scale numerical features.
3.  **Machine Learning Engine** -- Train the Random Forest
    classification model.
4.  **Evaluation** -- Assess model performance and generate outputs such
    as a confusion matrix.
5.  **Dashboard** -- Present churn insights and interactive analytics
    through the user interface.

## Technology Stack

  -----------------------------------------------------------------------
  Layer                   Technology              Purpose
  ----------------------- ----------------------- -----------------------
  Programming language    Python 3.10+            Data processing, model
                                                  development, and
                                                  backend scripts

  Core processing         Pandas, NumPy           DataFrame manipulation,
                                                  missing-value handling,
                                                  and numerical
                                                  operations

  Machine learning        Scikit-learn            Label encoding,
                                                  standardisation,
                                                  train-test splitting,
                                                  and Random Forest
                                                  classification

  Visualisation           Matplotlib, Seaborn,    Confusion matrices,
                          Plotly                  feature importance, and
                                                  data distribution plots

  User interface          Streamlit / Flask       Interactive dashboard
                                                  and application
                                                  interface

  API and batch           Flask / FastAPI         Proposed endpoints for
  processing                                      batch CSV scoring and
                                                  CRM integration
  -----------------------------------------------------------------------

*This table reflects the technology stack recommended in the proposal.
Document the framework actually used in the implemented version of the
project.*

## Dashboard Preview and Sample Metrics

The proposal includes a sample dashboard mockup on page 3. Its
demonstration values are:

  Dashboard Metric           Sample Value
  ------------------------ --------------
  Total customers                   7,043
  Overall churn rate                26.5%
  Model accuracy                    84.2%
  Average monthly charge          \$64.76

The mockup also illustrates churn risk by contract type:

  Contract Type      Sample Churn Risk Risk Label
  ---------------- ------------------- ------------
  Month-to-Month                 42.7% High
  One-Year                       11.2% Low
  Two-Year                        2.8% Minimal

**Note:** These are sample values shown in the proposal's dashboard
mockup. They are not necessarily results from the model implemented in
the project.

## Project Implementation Roadmap

### Minimum Viable Project (MVP)

-   Telco dataset ingestion and cleaning.
-   Categorical feature encoding and numerical standardisation.
-   Random Forest baseline model.
-   Accuracy and confusion matrix outputs.

### Advanced Enhancements

-   Interactive dashboard using Streamlit.
-   Real-time What-If contract simulator.
-   Exportable customer retention summary reports.
-   Hyperparameter tuning using `GridSearchCV`.

## Expected Benefits

-   Identify potentially at-risk customers earlier.
-   Understand the factors contributing to customer churn.
-   Move from reactive retention to proactive intervention.
-   Explore possible changes in customer conditions before choosing an
    action.
-   Generate targeted retention recommendations.
-   Support business decisions with customer-level and overall churn
    insights.

## Conclusion

ChurnPulse AI turns customer data into practical business intelligence.
By combining a Random Forest prediction model with data preprocessing,
feature impact analysis, interactive simulations, and automated
retention actions, the project aims to help businesses understand
customer attrition and take preventive steps. Its end-to-end workflow
connects machine learning outputs with an interactive management
experience.

------------------------------------------------------------------------

**Project name:** ChurnPulse AI -- Customer Attrition Intelligence\
**Dataset:** Telco Customer Churn\
**Primary machine learning algorithm:** Random Forest Classifier
