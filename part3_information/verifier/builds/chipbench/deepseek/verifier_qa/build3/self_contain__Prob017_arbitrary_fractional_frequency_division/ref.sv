`timescale 1ns/1ps

module RefModule(
    input clk_in,
    input rst,
    output reg clk_out
);
    localparam [7:0] M_N = 8'd87;
    localparam [7:0] C89 = 8'd24;
    localparam [4:0] DIV_E = 5'd8;
    localparam [4:0] DIV_O = 5'd9;

    reg [4:0] cnt;
    reg [7:0] cyc_cnt;
    reg div_sel;
    wire [4:0] div_cur = div_sel ? DIV_O : DIV_E;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cnt <= 5'd0;
            cyc_cnt <= 8'd0;
            div_sel <= 1'b0;
            clk_out <= 1'b0;
        end else begin
            cyc_cnt <= (cyc_cnt == M_N - 8'd1) ? 8'd0 : (cyc_cnt + 8'd1);
            if ((cyc_cnt == C89 - 8'd1) || (cyc_cnt == M_N - 8'd1))
                div_sel <= ~div_sel;
            cnt <= (cnt == div_cur - 5'd1) ? 5'd0 : (cnt + 5'd1);
            clk_out <= (cnt <= ((div_cur >> 2) + 5'd1));
        end
    end
endmodule
