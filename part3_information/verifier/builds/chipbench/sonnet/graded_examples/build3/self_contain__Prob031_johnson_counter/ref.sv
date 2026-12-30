// Reference model: 4-bit Johnson counter 0000 -> 1000 -> 1100 -> 1110 -> 1111 -> 0111 -> 0011 -> 0001 -> 0000
module RefModule (
    input        clk,
    input        rst_n,
    output reg [3:0] Q
);
    reg [3:0] nq;
    always @* begin
        case (Q)
            4'b0000: nq = 4'b1000;
            4'b1000: nq = 4'b1100;
            4'b1100: nq = 4'b1110;
            4'b1110: nq = 4'b1111;
            4'b1111: nq = 4'b0111;
            4'b0111: nq = 4'b0011;
            4'b0011: nq = 4'b0001;
            4'b0001: nq = 4'b0000;
            default: nq = 4'bxxxx;   // unreachable states are never visited
        endcase
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) Q <= 4'b0000;
        else        Q <= nq;
    end
endmodule
