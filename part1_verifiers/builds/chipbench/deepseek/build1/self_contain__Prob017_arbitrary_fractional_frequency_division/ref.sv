module RefModule(
    input  clk_in,
    input  rst,
    output reg clk_out
);
    parameter M_N  = 8'd87;
    parameter c89  = 8'd24;
    parameter div_e = 5'd8;
    parameter div_o = 5'd9;
    reg [7:0] cyc_cnt;
    reg [4:0] div_cnt;
    reg [4:0] div_r;
    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            cyc_cnt <= 8'd0;
            div_cnt <= 5'd0;
            div_r <= div_e;
            clk_out <= 1'b0;
        end else begin
            if (cyc_cnt == c89 - 8'd1) div_r <= div_o;
            else if (cyc_cnt == M_N - 8'd1) div_r <= div_e;
            if (cyc_cnt == M_N - 8'd1) cyc_cnt <= 8'd0;
            else cyc_cnt <= cyc_cnt + 8'd1;
            if (div_cnt == div_r - 5'd1) div_cnt <= 5'd0;
            else div_cnt <= div_cnt + 5'd1;
            clk_out <= (div_cnt <= ((div_r >> 2) + 5'd1));
        end
    end
endmodule
