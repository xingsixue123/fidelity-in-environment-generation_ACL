// Reference: 4-bit Gray counter advancing every second clock; first becomes 0001 at the 2nd rising
// edge after reset release. Asynchronous active-low reset to 0000.
module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);
    reg       phase;
    reg [3:0] bin;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            phase <= 1'b0; bin <= 4'd0; gray_out <= 4'd0;
        end else begin
            phase <= ~phase;
            if (phase) begin
                bin      <= bin + 4'd1;
                gray_out <= (bin + 4'd1) ^ ((bin + 4'd1) >> 1);
            end
        end
    end
endmodule
