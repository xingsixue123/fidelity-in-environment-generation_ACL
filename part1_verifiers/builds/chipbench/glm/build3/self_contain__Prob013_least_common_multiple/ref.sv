module RefModule (
    input wire clk,
    input logic rst_n,
    input logic [7:0] A,
    input logic [7:0] B,
    input logic vld_in,
    output logic [15:0] lcm_out,
    output logic [7:0] mcd_out,
    output logic vld_out
);
    logic [7:0] a, b;
    logic [15:0] product;
    logic busy;
    logic finish;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a <= 0; b <= 0; product <= 0; busy <= 0; finish <= 0;
            lcm_out <= 0; mcd_out <= 0; vld_out <= 0;
        end else begin
            vld_out <= 0;
            if (finish) begin
                mcd_out <= a;
                lcm_out <= product / a;
                vld_out <= 1;
                finish <= 0;
            end else if (vld_in && !busy) begin
                if (A == 0 || B == 0) begin
                    a <= 0; b <= 0; product <= 0; busy <= 0; finish <= 1;
                end else begin
                    a <= A; b <= B; product <= A * B; busy <= 1;
                end
            end else if (busy) begin
                if (a == b) begin busy <= 0; finish <= 1; end
                else if (a > b) a <= a - b;
                else b <= b - a;
            end
        end
    end
endmodule

