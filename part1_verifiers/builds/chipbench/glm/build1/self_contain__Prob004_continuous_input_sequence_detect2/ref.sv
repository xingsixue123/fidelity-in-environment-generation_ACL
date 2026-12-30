module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic data,
    input  logic data_valid,
    output logic match
);
    localparam int A=0, B=1, C=2, D=3, E=4;
    int state;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) state <= A;
        else if (!data_valid) state <= A;
        else case (state)
            A: state <= data ? A : B;
            B: state <= data ? C : B;
            C: state <= data ? C : D;
            D: state <= data ? C : E;
            E: state <= data ? C : B;
        endcase
    end
    assign match = (state == E);
endmodule
