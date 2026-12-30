`timescale 1ns/1ps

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
    reg [7:0] amount;
    wire [7:0] price = sel ? 8'd25 : 8'd15;
    wire dispense = (amount >= price);

    always @(*) begin
        if (!rst) begin
            out1 = 1'b0;
            out2 = 1'b0;
            out3 = 1'b0;
        end else begin
            out1 = dispense && !sel;
            out2 = dispense && sel;
            out3 = dispense && (amount > price);
        end
    end

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            amount <= 8'd0;
        end else if (dispense) begin
            amount <= 8'd0;
        end else if (d1) begin
            amount <= amount + 8'd1;
        end else if (d2) begin
            amount <= amount + 8'd2;
        end
    end
endmodule
