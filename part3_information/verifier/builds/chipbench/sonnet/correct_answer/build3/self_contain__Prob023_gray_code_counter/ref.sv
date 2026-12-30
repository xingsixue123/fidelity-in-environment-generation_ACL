// Reference model: 4-bit Gray code counter, advances every second clock.
module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);
    reg       half;                      // 0: idle cycle, 1: increment cycle
    wire [3:0] g = gray_out;
    wire [3:0] bin_cur = {g[3], g[3]^g[2], g[3]^g[2]^g[1], g[3]^g[2]^g[1]^g[0]};
    wire [3:0] bin_nxt = bin_cur + 4'd1;
    wire [3:0] gray_nxt = bin_nxt ^ {1'b0, bin_nxt[3:1]};

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            gray_out <= 4'b0000;
            half     <= 1'b0;
        end else begin
            half <= ~half;
            if (half)
                gray_out <= gray_nxt;
        end
    end
endmodule
