module RefModule(input clk, input rst_n, output reg [5:0] second, output reg [5:0] minute);
reg frozen;
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        second <= 6'd0; minute <= 6'd0; frozen <= 1'b0;
    end else if (!frozen) begin
        if (second == 6'd60) begin
            second <= 6'd1;
            if (minute == 6'd59) begin
                minute <= 6'd60; frozen <= 1'b1;
            end else minute <= minute + 1'b1;
        end else second <= second + 1'b1;
    end
end
endmodule
