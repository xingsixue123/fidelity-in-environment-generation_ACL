`timescale 1ns/1ps

module RefModule(
    input clk,
    input rst_n,
    input a,
    output match
);
    reg [8:0] shift_reg;
    reg front_half, back_half;

    assign match = front_half & back_half;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            shift_reg <= 9'd0;
            front_half <= 1'b0;
            back_half <= 1'b0;
        end else begin
            shift_reg <= {shift_reg[7:0], a};
            front_half <= (shift_reg[8:6] == 3'b011);
            back_half <= (shift_reg[2:0] == 3'b110);
        end
    end
endmodule
