// Reference: 4-bit Johnson counter, async active-low reset to 0000,
// sequence 0000 -> 1000 -> 1100 -> 1110 -> 1111 -> 0111 -> 0011 -> 0001 -> 0000 (shift right, feed back ~Q[0]).
module RefModule (
    input  clk,
    input  rst_n,
    output reg [3:0] Q
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) Q <= 4'b0000;
        else        Q <= {~Q[0], Q[3:1]};
    end
endmodule
