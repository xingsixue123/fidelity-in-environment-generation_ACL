// Reference model: 4-bit Johnson (twisted ring) counter
// 0000 -> 1000 -> 1100 -> 1110 -> 1111 -> 0111 -> 0011 -> 0001 -> 0000
module RefModule (
    input            clk,
    input            rst_n,
    output reg [3:0] Q
);
    wire fb = ~Q[0];
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            Q <= 4'b0000;
        else
            Q <= {fb, Q[3:1]};
    end
endmodule
