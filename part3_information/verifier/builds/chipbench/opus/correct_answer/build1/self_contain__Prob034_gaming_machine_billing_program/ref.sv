`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: prepaid billing.  At each edge: set -> remain += money (no deduction);
// otherwise remain -= 1 (normal) / 2 (boost) if remain is large enough, else hold.
// yellow / red are registered from the balance before the edge (yellow: 0 < remain < 10,
// red: remain < 1 normal / < 2 boost, boost as sampled at that edge).
// rst_n asynchronous: remain 0; the light values during reset are not specified (X).
module RefModule (
    input            clk,
    input            rst_n,
    input      [9:0] money,
    input            set,
    input            boost,
    output reg [9:0] remain,
    output reg       yellow,
    output reg       red
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            remain <= 10'd0; yellow <= 1'bx; red <= 1'bx;
        end else begin
            yellow <= (remain != 10'd0) && (remain < 10'd10);
            red    <= boost ? (remain < 10'd2) : (remain < 10'd1);
            if (set)                            remain <= remain + money;
            else if (boost && remain >= 10'd2)  remain <= remain - 10'd2;
            else if (!boost && remain >= 10'd1) remain <= remain - 10'd1;
        end
    end
endmodule
