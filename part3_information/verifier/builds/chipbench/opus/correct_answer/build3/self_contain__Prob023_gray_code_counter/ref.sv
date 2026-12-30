// Reference model: 4-bit Gray counter advancing every second rising edge (first 0001 at the second edge
// after reset release). Asynchronous active-low reset to 0000.
module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);
    reg       ph;
    reg [3:0] bin;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            gray_out <= 4'd0; ph <= 1'b0; bin <= 4'd0;
        end else begin
            ph <= ~ph;
            if (ph) begin
                bin      <= bin + 4'd1;
                gray_out <= (bin + 4'd1) ^ ((bin + 4'd1) >> 1);
            end
        end
    end
endmodule
