module TopModule (
    input  wire       clk,
    input  wire       rst_n,
    output reg  [3:0] Q
);
    // Johnson counter: shift right, feeding the inverted LSB into the MSB
    // 0000 -> 1000 -> 1100 -> 1110 -> 1111 -> 0111 -> 0011 -> 0001 -> 0000
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            Q <= 4'b0000;
        else
            Q <= {~Q[0], Q[3:1]};
    end
endmodule
