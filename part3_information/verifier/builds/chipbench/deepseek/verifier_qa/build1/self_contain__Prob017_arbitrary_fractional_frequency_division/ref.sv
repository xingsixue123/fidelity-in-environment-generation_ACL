module RefModule #(
    parameter M_N = 8'd87,
    parameter c89 = 8'd24,
    parameter div_e = 5'd8,
    parameter div_o = 5'd9
) (
    input clk_in,
    input rst,
    output reg clk_out
);
    reg [7:0] cyc_cnt;
    reg [4:0] cnt, div;
    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc_cnt <= 0; cnt <= 0; div <= div_e; clk_out <= 0;
        end else begin
            if (cyc_cnt == M_N - 1) cyc_cnt <= 0;
            else cyc_cnt <= cyc_cnt + 1'b1;
            if (cyc_cnt == c89 - 1) div <= div_o;
            else if (cyc_cnt == M_N - 1) div <= div_e;
            if (cnt == div - 1) cnt <= 0;
            else cnt <= cnt + 1'b1;
            clk_out <= (cnt <= ((div >> 2) + 1));
        end
    end
endmodule
