module RefModule(input clk, input rst_n, input [9:0] money, input set, input boost,
                 output reg [9:0] remain, output reg yellow, output reg red);
wire [9:0] cost = boost ? 10'd2 : 10'd1;
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) remain <= 10'd0;
    else if (set) remain <= remain + money;
    else if (remain >= cost) remain <= remain - cost;
end
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin yellow <= 1'b0; red <= 1'b0; end
    else begin
        yellow <= (remain > 10'd0) && (remain < 10'd10);
        red <= boost ? (remain < 10'd2) : (remain < 10'd1);
    end
end
endmodule
