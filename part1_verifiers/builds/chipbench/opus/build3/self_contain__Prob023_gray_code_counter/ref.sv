// Reference model: 4-bit Gray counter advancing every second rising edge (first 0001 at the second
// edge after reset release); gray_out = gray(binary count). Async active-low reset to 0.
module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] gray_out
);
    reg [3:0] bin;
    reg       phase;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            bin <= 4'd0; phase <= 1'b0;
        end else begin
            phase <= ~phase;
            if (phase) bin <= bin + 4'd1;
        end
    end
    always @(*) gray_out = bin ^ (bin >> 1);
endmodule
