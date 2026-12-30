module RefModule(
    input  logic clk,
    input  logic rst,
    input  logic data,
    output logic flag
);
    localparam int S0=0, S1=1, S2=2, S3=3, S4=4;
    int state;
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
    always_ff @(posedge clk or negedge rst)
        if (!rst) flag <= 0; else flag <= (state == S4);
endmodule
