// Reference model: hexadecimal settable counter whose outputs lag the internal count by one clock.
//   internal register `count`: reset -> 0; each edge: set ? set_num : count + 1 (wraps F -> 0)
//   outputs (registered): number <= count (value before this edge's update), zero <= (count == 0)
// Asynchronous active-low reset clears count, number and zero (zero = 0 while in reset,
// zero becomes 1 at the first edge after release because number = count = 0).
module RefModule (
    input            clk,
    input            rst_n,        // active low, asynchronous
    input            set,
    input      [3:0] set_num,
    output reg       zero,
    output reg [3:0] number
);
    reg [3:0] count;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            count  <= 4'd0;
            number <= 4'd0;
            zero   <= 1'b0;
        end else begin
            if (set) count <= set_num;
            else     count <= count + 4'd1;
            number <= count;
            zero   <= (count == 4'd0);
        end
    end
endmodule
