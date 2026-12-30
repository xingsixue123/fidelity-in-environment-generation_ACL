module RefModule(input clk_in, input rst, output reg clk_out);
localparam M_N = 8'd87;
localparam C89 = 8'd24;
localparam DIV_E = 5'd8;
localparam DIV_O = 5'd9;
reg odd_period;
reg [7:0] cyc_cnt;
reg [3:0] in_cnt;
wire [4:0] div = odd_period ? DIV_O : DIV_E;
wire [4:0] high_count = (div >> 2) + 5'd1;
always @(posedge clk_in or negedge rst) begin
    if (!rst) begin
        odd_period <= 1'b0; cyc_cnt <= 8'd0; in_cnt <= 4'd0; clk_out <= 1'b0;
    end else begin
        if (in_cnt == div - 1'b1) begin
            in_cnt <= 4'd0;
            if (cyc_cnt == M_N - 1'b1) cyc_cnt <= 8'd0;
            else cyc_cnt <= cyc_cnt + 1'b1;
            if (cyc_cnt == C89 - 1'b1 || cyc_cnt == M_N - 1'b1) odd_period <= ~odd_period;
            clk_out <= 1'b1;
        end else begin
            in_cnt <= in_cnt + 1'b1;
            clk_out <= (in_cnt <= high_count);
        end
    end
end
endmodule
