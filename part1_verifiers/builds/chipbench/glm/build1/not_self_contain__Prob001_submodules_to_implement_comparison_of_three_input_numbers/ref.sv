module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic [7:0] a,
    input  logic [7:0] b,
    input  logic [7:0] c,
    output logic [7:0] d
);
    logic [7:0] min_ab, min_abc;
    always_comb begin
        min_ab = (a < b) ? a : b;
        min_abc = (min_ab < c) ? min_ab : c;
    end
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) d <= 0;
        else d <= min_abc;
    end
endmodule
