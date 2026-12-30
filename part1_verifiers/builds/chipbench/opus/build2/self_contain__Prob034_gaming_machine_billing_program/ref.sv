`timescale 1 ps/1 ps
// Reference: game machine billing. set=1: remain += money (no deduction that cycle); otherwise
// remain -= 2 (boost) or 1 (normal) if remain is at least that amount, else holds.
// yellow/red are registered from the balance before the edge: yellow <= 0 < remain < 10,
// red <= remain < (boost ? 2 : 1) using boost sampled at that edge. Asynchronous active-low reset.
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [9:0] money,
    input  wire       set,
    input  wire       boost,
    output reg  [9:0] remain,
    output reg        yellow,
    output reg        red
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)                   remain <= 10'd0;
        else if (set)                 remain <= remain + money;
        else if (boost) begin
            if (remain >= 10'd2)      remain <= remain - 10'd2;
        end else if (remain >= 10'd1) remain <= remain - 10'd1;
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            yellow <= 1'b0; red <= 1'b0;
        end else begin
            yellow <= (remain > 10'd0) && (remain < 10'd10);
            red    <= boost ? (remain < 10'd2) : (remain < 10'd1);
        end
    end
endmodule
