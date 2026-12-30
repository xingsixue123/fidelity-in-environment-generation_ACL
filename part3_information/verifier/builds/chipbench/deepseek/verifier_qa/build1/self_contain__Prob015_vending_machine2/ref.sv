module RefModule(
    input clk,
    input rst,
    input d1,
    input d2,
    input sel,
    output reg out1,
    output reg out2,
    output reg out3
);
    reg [11:0] amount;
    wire [1:0] add = d1 ? 2'd1 : (d2 ? 2'd2 : 2'd0);
    wire [11:0] price = sel ? 12'd5 : 12'd3;
    wire avail = (amount >= price);
    always @(*) begin
        out1 = 0; out2 = 0; out3 = 0;
        if (!rst) begin
            out1 = 0; out2 = 0; out3 = 0;
        end else if (avail) begin
            if (sel) out2 = 1; else out1 = 1;
            if (amount > price) out3 = 1;
        end
    end
    always @(posedge clk or negedge rst) begin
        if (!rst) amount <= 0;
        else if (avail) amount <= 0;
        else amount <= amount + add;
    end
endmodule
