module RefModule(
    input clk, rst_n, data, data_valid, output logic match
);
    typedef enum logic [2:0] {S0,S1,S2,S3,ACC} state_t;
    state_t state;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) state<=S0;
        else case (state)
            S0: state <= data_valid ? (data ? S1 : S0) : S0;
            S1: state <= data_valid ? (data ? S1 : S2) : S0;
            S2: state <= data_valid ? (data ? S3 : S0) : S0;
            S3: state <= data_valid ? (data ? S1 : ACC) : S0;
            ACC: state <= S0;
        endcase
    end
    assign match = (state == ACC);
endmodule
