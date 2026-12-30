module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic data,
    output logic match,
    output logic not_match
);
    localparam int S0=0, S1=1, S2=2, S3=3, S4=4, S5=5;
    int state;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) state <= S0;
        else case (state)
            S0: state <= data ? S1 : S0;
            S1: state <= data ? S2 : S0;
            S2: state <= data ? S3 : S0;
            S3: state <= data ? S4 : S0;
            S4: state <= data ? S5 : S0;
            S5: state <= S0;
        endcase
    end
    assign match = (rst_n == 1'b1) && (state == S5);
    assign not_match = (rst_n == 1'b1) && (state == S6);
    localparam int S6 = 6;
endmodule
