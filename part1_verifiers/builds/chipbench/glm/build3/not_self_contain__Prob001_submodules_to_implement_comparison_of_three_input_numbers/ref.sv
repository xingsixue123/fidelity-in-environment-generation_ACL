module RefModule (
    input wire clk,
    input logic rst_n,
    input logic [7:0] a,
    input logic [7:0] b,
    input logic [7:0] c,
    output logic [7:0] d
);
    logic [7:0] stage1, c_r;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            stage1 <= 0;
            c_r <= 0;
            d <= 0;
        end else begin
            stage1 <= (a < b) ? a : b;
            c_r <= c;
            d <= (stage1 < c_r) ? stage1 : c_r;
        end
    end
endmodule

