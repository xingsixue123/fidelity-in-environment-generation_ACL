// Reference model: prepaid gaming machine billing. Active-low asynchronous reset (remain=0, lights off).
// At each rising edge (rst_n=1), using the values BEFORE the edge:
//   yellow <= (0 < remain < 10)                      (registered, reflects the previous balance)
//   red    <= boost ? (remain < 2) : (remain < 1)    (registered, mode taken from the current boost input)
//   remain <= set ? remain + money                   (charging has priority, no deduction in that cycle)
//           : remain >= ded ? remain - ded : remain  (ded = boost ? 2 : 1; hold when insufficient)
// The testbench never drives set/money such that remain + money exceeds 1023 (overflow behaviour is not specified).
module RefModule (
    input        clk,
    input        rst_n,
    input  [9:0] money,
    input        set,
    input        boost,
    output reg [9:0] remain,
    output reg       yellow,
    output reg       red
);
    wire [9:0] ded = boost ? 10'd2 : 10'd1;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            remain <= 10'd0;
            yellow <= 1'b0;
            red    <= 1'b0;
        end else begin
            yellow <= (remain > 10'd0) && (remain < 10'd10);
            red    <= (remain < ded);
            if (set)
                remain <= remain + money;
            else if (remain >= ded)
                remain <= remain - ded;
        end
    end
endmodule
