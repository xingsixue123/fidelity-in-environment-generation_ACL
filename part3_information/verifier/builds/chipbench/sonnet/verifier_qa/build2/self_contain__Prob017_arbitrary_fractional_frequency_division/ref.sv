module RefModule (
    input  clk_in,
    input  rst,
    output reg clk_out
);
    parameter M_N   = 8'd87;
    parameter c89   = 8'd24;   // 8/9 clock switching point
    parameter div_e = 5'd8;    // even period
    parameter div_o = 5'd9;    // odd period

    reg [7:0] cyc_cnt;         // 0 .. M_N-1 over one 87-cycle super period
    reg [4:0] pc;              // in-period counter 0 .. div-1
    reg       odd;             // 0: periods of div_e, 1: periods of div_o
    wire [4:0] div = odd ? div_o : div_e;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc_cnt <= 8'd0;
            pc      <= 5'd0;
            odd     <= 1'b0;
            clk_out <= 1'b0;
        end else begin
            cyc_cnt <= (cyc_cnt == M_N - 1) ? 8'd0 : cyc_cnt + 8'd1;
            if (cyc_cnt == c89 - 1 || cyc_cnt == M_N - 1) odd <= ~odd;
            pc      <= (pc == div - 1) ? 5'd0 : pc + 5'd1;
            clk_out <= (pc <= (div >> 2) + 1);            // pre-edge pc: first rise at first edge after reset release
        end
    end
endmodule
