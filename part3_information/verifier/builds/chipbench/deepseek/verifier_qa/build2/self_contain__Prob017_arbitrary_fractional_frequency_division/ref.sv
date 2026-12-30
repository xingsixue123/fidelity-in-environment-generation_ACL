module RefModule (
    input  wire clk_in,
    input  wire rst,
    output reg  clk_out
);
    localparam [7:0] M_N  = 8'd87;
    localparam [7:0] c89  = 8'd24;
    localparam [4:0] div_e = 5'd8;
    localparam [4:0] div_o = 5'd9;

    reg [4:0] period_cnt;
    reg [6:0] cyc_cnt;
    wire [4:0] div = (cyc_cnt <= c89 - 8'd1) ? div_e : div_o;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            period_cnt <= 5'd0;
            cyc_cnt <= 7'd0;
            clk_out <= 1'b0;
        end else begin
            period_cnt <= (period_cnt == div - 5'd1) ? 5'd0 : period_cnt + 5'd1;
            cyc_cnt <= (cyc_cnt == M_N - 8'd1) ? 7'd0 : cyc_cnt + 7'd1;
            clk_out <= (period_cnt <= ((div >> 2) + 5'd1));
        end
    end
endmodule
