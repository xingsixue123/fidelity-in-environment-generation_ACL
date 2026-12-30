module RefModule(
    input  wire clk_in,
    input  wire rst,
    output reg  clk_out
);
    localparam [7:0] M_N = 8'd87;
    localparam [7:0] c89 = 8'd24;
    localparam [4:0] div_e = 5'd8;
    localparam [4:0] div_o = 5'd9;
    reg [6:0] cyc_cnt;
    reg [4:0] div_cnt;
    reg odd;
    wire [4:0] div = odd ? div_o : div_e;
    wire [4:0] high_lim = (div >> 2) + 5'd1;
    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc_cnt <= 8'd0;
            div_cnt <= 5'd0;
            odd <= 1'b0;
            clk_out <= 1'b0;
        end else begin
            clk_out <= (div_cnt <= high_lim);
            div_cnt <= (div_cnt == div - 5'd1) ? 5'd0 : div_cnt + 5'd1;
            if (cyc_cnt == c89 - 8'd1 || cyc_cnt == M_N - 8'd1) odd <= ~odd;
            cyc_cnt <= (cyc_cnt == M_N - 8'd1) ? 8'd0 : cyc_cnt + 8'd1;
        end
    end
endmodule
