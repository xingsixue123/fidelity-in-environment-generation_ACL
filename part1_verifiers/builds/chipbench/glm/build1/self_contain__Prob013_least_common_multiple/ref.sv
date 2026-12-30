module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic [7:0] A,
    input  logic [7:0] B,
    input  logic vld_in,
    output logic [15:0] lcm_out,
    output logic [7:0] mcd_out,
    output logic vld_out
);
    logic [7:0] x, y, orig_a, orig_b;
    int state;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin state <= 0; x <= 0; y <= 0; orig_a <= 0; orig_b <= 0; vld_out <= 0; lcm_out <= 0; mcd_out <= 0; end
        else begin
            vld_out <= 0;
            case (state)
                0: if (vld_in && A != 0 && B != 0) begin x <= A; y <= B; orig_a <= A; orig_b <= B; state <= 1; end
                1: if (x == y) begin
                       mcd_out <= x;
                       lcm_out <= (orig_a / x) * orig_b;
                       vld_out <= 1;
                       state <= 0;
                   end else if (x > y) x <= x - y;
                   else y <= y - x;
            endcase
        end
    end
endmodule
