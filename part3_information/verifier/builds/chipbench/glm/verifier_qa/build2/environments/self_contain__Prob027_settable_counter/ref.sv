module RefModule(input clk, input rst_n, input set, input [3:0] set_num, output reg zero, output reg [3:0] number);
reg [3:0] count;
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        count <= 4'd0; number <= 4'd0; zero <= 1'b0;
    end else begin
        count <= set ? set_num : count + 1'b1;
        number <= count;
        zero <= (count == 4'd0);
    end
end
endmodule
