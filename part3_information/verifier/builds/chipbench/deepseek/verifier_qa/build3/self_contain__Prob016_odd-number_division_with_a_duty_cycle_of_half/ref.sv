`timescale 1ns/1ps

module RefModule(
    input clk_in,
    input rst,
    output clk_out7
);
    reg [2:0] counter;
    reg clkp, clkn;

    assign clk_out7 = clkp | clkn;

    always @(posedge clk_in or negedge rst) begin
        if (!rst) begin
            counter <= 3'd0;
            clkp <= 1'b0;
        end else begin
            counter <= (counter == 3'd6) ? 3'd0 : (counter + 3'd1);
            if (counter == 3'd3) clkp <= 1'b1;
            else if (counter == 3'd6) clkp <= 1'b0;
        end
    end

    always @(negedge clk_in or negedge rst) begin
        if (!rst) begin
            clkn <= 1'b0;
        end else begin
            if (counter == 3'd3) clkn <= 1'b1;
            else if (counter == 3'd6) clkn <= 1'b0;
        end
    end
endmodule
