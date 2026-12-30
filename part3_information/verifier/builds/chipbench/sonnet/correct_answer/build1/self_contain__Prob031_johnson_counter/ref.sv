// Reference model: 4-bit Johnson counter, active-low asynchronous reset to 0000.
// Sequence: 0000 -> 1000 -> 1100 -> 1110 -> 1111 -> 0111 -> 0011 -> 0001 -> 0000
module RefModule (
    input        clk,
    input        rst_n,
    output reg [3:0] Q
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            Q <= 4'b0000;
        else begin
            case (Q)
                4'b0000: Q <= 4'b1000;
                4'b1000: Q <= 4'b1100;
                4'b1100: Q <= 4'b1110;
                4'b1110: Q <= 4'b1111;
                4'b1111: Q <= 4'b0111;
                4'b0111: Q <= 4'b0011;
                4'b0011: Q <= 4'b0001;
                4'b0001: Q <= 4'b0000;
                default: Q <= 4'b0000;   // unreachable
            endcase
        end
    end
endmodule
