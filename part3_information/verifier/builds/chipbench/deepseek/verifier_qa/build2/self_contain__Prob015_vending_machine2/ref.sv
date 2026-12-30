module RefModule (
    input  wire clk,
    input  wire rst,
    input  wire d1,
    input  wire d2,
    input  wire sel,
    output reg  out1,
    output reg  out2,
    output reg  out3
);
    reg [7:0] amount;
    wire [7:0] price = sel ? 8'd5 : 8'd3;
    wire disp = (amount >= price);

    always @(*) begin
        if (!rst) begin
            out1 = 1'b0;
            out2 = 1'b0;
            out3 = 1'b0;
        end else begin
            out1 = (sel == 1'b0) && disp;
            out2 = (sel == 1'b1) && disp;
            out3 = disp && (amount > price);
        end
    end

    always @(posedge clk or negedge rst) begin
        if (!rst)
            amount <= 8'd0;
        else if (disp)
            amount <= 8'd0;
        else if (d1)
            amount <= amount + 8'd1;
        else if (d2)
            amount <= amount + 8'd2;
    end
endmodule
