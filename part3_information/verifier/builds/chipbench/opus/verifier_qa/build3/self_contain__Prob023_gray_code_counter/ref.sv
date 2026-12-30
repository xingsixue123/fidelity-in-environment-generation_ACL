// Reference: 4-bit Gray counter advancing every second rising edge
// (first 0001 at the 2nd edge after reset release). Async active-low reset.
module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);
    reg       half;
    reg [3:0] bin;
    wire [3:0] bin_next = bin + 4'd1;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            half     <= 1'b0;
            bin      <= 4'd0;
            gray_out <= 4'd0;
        end else begin
            half <= ~half;
            if (half) begin
                bin      <= bin_next;
                gray_out <= bin_next ^ (bin_next >> 1);
            end
        end
    end
endmodule
