// Reference model: settable hex counter with outputs delayed one extra cycle.
// Internal count: set ? set_num : count + 1 at each rising edge; number <= internal count and
// zero <= (internal count == 0) at each rising edge. Asynchronous active-low reset: count, number, zero = 0.
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       set,
    input  wire [3:0] set_num,
    output reg        zero,
    output reg  [3:0] number
);
    reg [3:0] cnt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 4'd0; number <= 4'd0; zero <= 1'b0;
        end else begin
            cnt    <= set ? set_num : cnt + 4'd1;
            number <= cnt;
            zero   <= (cnt == 4'd0);
        end
    end
endmodule
