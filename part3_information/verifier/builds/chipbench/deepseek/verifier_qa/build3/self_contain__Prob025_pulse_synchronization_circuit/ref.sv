`timescale 1ns/1ps

module RefModule(
    input clk_fast,
    input clk_slow,
    input rst_n,
    input data_in,
    output data_out
);
    reg fast_toggle;
    reg sync1, sync2, sync3;

    assign data_out = sync2 ^ sync3;

    always @(posedge clk_fast or negedge rst_n) begin
        if (!rst_n) fast_toggle <= 1'b0;
        else if (data_in) fast_toggle <= ~fast_toggle;
    end

    always @(posedge clk_slow or negedge rst_n) begin
        if (!rst_n) begin
            sync1 <= 1'b0;
            sync2 <= 1'b0;
            sync3 <= 1'b0;
        end else begin
            sync1 <= fast_toggle;
            sync2 <= sync1;
            sync3 <= sync2;
        end
    end
endmodule
