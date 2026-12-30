module RefModule (
    input wire clk,
    input logic rst_n,
    input logic [3:0] mul_a,
    input logic [3:0] mul_b,
    output logic [7:0] mul_out
);
    logic [3:0] a1, b1;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a1 <= 0; b1 <= 0; mul_out <= 0;
        end else begin
            a1 <= mul_a;
            b1 <= mul_b;
            mul_out <= a1 * b1;
        end
    end
endmodule

