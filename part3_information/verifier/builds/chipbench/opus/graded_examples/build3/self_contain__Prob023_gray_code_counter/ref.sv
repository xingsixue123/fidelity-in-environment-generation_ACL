`default_nettype wire
module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);
    // Binary count advances every second rising edge after reset release:
    // edge1 -> 0000, edge2 -> 0001, edge3 -> 0001, edge4 -> 0011, ...
    reg       phase;
    reg [3:0] bin;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            phase <= 1'b0;
            bin   <= 4'd0;
        end else begin
            phase <= ~phase;
            if (phase) bin <= bin + 4'd1;
        end
    end
    always @(*) gray_out = bin ^ (bin >> 1);
endmodule
