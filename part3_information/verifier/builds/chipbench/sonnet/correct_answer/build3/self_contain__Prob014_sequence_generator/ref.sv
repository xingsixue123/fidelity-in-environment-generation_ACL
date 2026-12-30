// Reference model: cyclic sequence 001011 generator.
//   6-bit register "pat", reset to 001011, rotates left by one every clock;
//   data is a registered copy of pat[5] (so it lags the rotation by one clock).
//   rst_n: active-low asynchronous reset; data = 0 and pat = 001011 while rst_n is low.
module RefModule (
    input  clk,
    input  rst_n,
    output reg data
);
    reg [5:0] pat;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pat  <= 6'b001011;
            data <= 1'b0;
        end else begin
            data <= pat[5];
            pat  <= {pat[4:0], pat[5]};
        end
    end
endmodule
