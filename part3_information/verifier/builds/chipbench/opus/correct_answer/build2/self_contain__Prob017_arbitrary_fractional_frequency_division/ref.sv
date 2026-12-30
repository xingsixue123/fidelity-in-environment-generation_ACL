module RefModule (
    input      clk_in,
    input      rst,        // active-low asynchronous reset
    output reg clk_out
);
    parameter M_N   = 8'd87;   // 87 input cycles = 3 periods of 8 + 7 periods of 9
    parameter c89   = 8'd24;   // 8/9 clock switching point
    parameter div_e = 5'd8;    // even period
    parameter div_o = 5'd9;    // odd period

    reg [7:0] cyc_cnt;         // position inside the 87-cycle frame
    reg [4:0] cnt;             // position inside the current divided period
    reg       odd;             // 0: 8-cycle periods, 1: 9-cycle periods
    wire [4:0] div = odd ? div_o : div_e;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc_cnt <= 8'd0;
            cnt     <= 5'd0;
            odd     <= 1'b0;
            clk_out <= 1'b0;
        end else begin
            cyc_cnt <= (cyc_cnt == M_N - 8'd1) ? 8'd0 : cyc_cnt + 8'd1;
            if (cyc_cnt == c89 - 8'd1)      odd <= 1'b1;
            else if (cyc_cnt == M_N - 8'd1) odd <= 1'b0;
            cnt     <= (cnt == div - 5'd1) ? 5'd0 : cnt + 5'd1;
            clk_out <= (cnt <= (div >> 2) + 5'd1);   // high for in-period counts 0..3
        end
    end
endmodule
