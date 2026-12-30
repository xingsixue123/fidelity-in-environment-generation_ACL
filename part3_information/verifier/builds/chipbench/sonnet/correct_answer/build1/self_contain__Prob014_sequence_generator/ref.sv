// Reference model: cyclic sequence generator 0,0,1,0,1,1 (001011 repeating), registered output.
// A 6-bit register initialised (on reset) to 001011 rotates left by one every clock; the output
// register data captures bit 5 of that register, so it lags the rotation by one clock:
//   reset      : data = 0 (immediately, asynchronous), register = 001011
//   edge 1..6  : data = 0,0,1,0,1,1   edge 7..12 : 0,0,1,0,1,1  ...
module RefModule (
    input      clk,
    input      rst_n,
    output reg data
);
    reg [5:0] rot;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            rot  <= 6'b001011;
            data <= 1'b0;
        end else begin
            data <= rot[5];
            rot  <= {rot[4:0], rot[5]};
        end
    end
endmodule
