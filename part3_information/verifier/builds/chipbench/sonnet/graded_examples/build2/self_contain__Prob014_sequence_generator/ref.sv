// Reference: registered output = bit 5 of a 6-bit register (reset value 001011) that rotates left each clock.
// Async active-low reset: data = 0 while rst_n is low.
module RefModule (
    input  clk,
    input  rst_n,
    output reg data
);
    reg [5:0] r;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            r    <= 6'b001011;
            data <= 1'b0;
        end else begin
            r    <= {r[4:0], r[5]};
            data <= r[5];
        end
    end
endmodule
