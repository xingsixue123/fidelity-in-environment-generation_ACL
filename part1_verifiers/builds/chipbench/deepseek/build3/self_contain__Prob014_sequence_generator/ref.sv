module RefModule(
    input  wire clk,
    input  wire rst_n,
    output reg  data
);
    reg [5:0] pattern;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pattern <= 6'b001011;
            data <= 1'b0;
        end else begin
            pattern <= {pattern[4:0], pattern[5]};
            data <= pattern[5];
        end
    end
endmodule
