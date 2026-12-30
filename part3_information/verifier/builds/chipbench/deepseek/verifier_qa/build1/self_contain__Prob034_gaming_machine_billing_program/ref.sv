module RefModule(
    input clk,
    input rst_n,
    input [9:0] money,
    input set,
    input boost,
    output reg [9:0] remain,
    output reg yellow,
    output reg red
);
    reg [9:0] remain_next;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            remain <= 0; yellow <= 0; red <= 0;
        end else begin
            if (set) remain_next = remain + money;
            else if (boost && remain < 10'd2) remain_next = remain;
            else if (!boost && remain < 10'd1) remain_next = remain;
            else remain_next = remain - (boost ? 10'd2 : 10'd1);
            remain <= remain_next;
            yellow <= (remain > 0) && (remain < 10);
            red <= boost ? (remain < 2) : (remain < 1);
        end
    end
endmodule
