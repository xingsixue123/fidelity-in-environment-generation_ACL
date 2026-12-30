module RefModule (
    input  clk_in,
    input  rst,        // active low, asynchronous
    output reg clk_out
);
    parameter M_N   = 8'd87;
    parameter c89   = 8'd24;   // 8/9 clock switching point
    parameter div_e = 5'd8;    // short period
    parameter div_o = 5'd9;    // long period

    reg [7:0] cyc_cnt;   // 0 .. M_N-1
    reg       odd;       // 0: current periods have div_e input cycles, 1: div_o
    reg [4:0] cnt;       // in-period counter, 0 .. div-1
    wire [4:0] div = odd ? div_o : div_e;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc_cnt <= 8'd0;
            odd     <= 1'b0;
            cnt     <= 5'd0;
            clk_out <= 1'b0;
        end else begin
            cyc_cnt <= (cyc_cnt == M_N - 1) ? 8'd0 : cyc_cnt + 8'd1;
            if (cyc_cnt == c89 - 1)        odd <= 1'b1;
            else if (cyc_cnt == M_N - 1)   odd <= 1'b0;
            cnt     <= (cnt == div - 1) ? 5'd0 : cnt + 5'd1;
            clk_out <= (cnt <= (div >> 2) + 1);
        end
    end
endmodule
