module RefModule(input clk, rst, data, output logic flag);
    typedef enum logic [2:0] {S0,S1,S2,S3,S4} state_t;
    state_t state;
    always_ff @(posedge clk or negedge rst) begin
        if (!rst) state <= S0;
        else case (state)
            S0: state <= data ? S1 : S0;
            S1: state <= data ? S2 : S1;
            S2: state <= data ? S3 : S2;
            S3: state <= data ? S4 : S3;
            S4: state <= data ? S1 : S0;
        endcase
    end
    always @(*) flag = (state == S4);
endmodule
