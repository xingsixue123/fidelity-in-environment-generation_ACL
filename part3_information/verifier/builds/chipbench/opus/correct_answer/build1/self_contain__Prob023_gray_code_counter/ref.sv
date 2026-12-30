`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: 4-bit Gray counter advancing every second clock; after reset release the
// second edge gives 0001.  rst_n asynchronous, active low.
module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);
    reg       tick;
    reg [3:0] bin;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            tick <= 1'b0; bin <= 4'd0; gray_out <= 4'd0;
        end else begin
            tick <= ~tick;
            if (tick) begin
                bin      <= bin + 4'd1;
                gray_out <= (bin + 4'd1) ^ ((bin + 4'd1) >> 1);
            end
        end
    end
endmodule
