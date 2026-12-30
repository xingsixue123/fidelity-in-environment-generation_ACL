// Reference model: five-state Moore machine (S0..S4); data=1 advances S0->S1->S2->S3->S4, S4 --1--> S1, S4 --0--> S0,
// data=0 holds in S1..S3 (and S0).  flag = 1 only in S4.  rst: asynchronous active low, forces S0 (flag 0) at once.
module RefModule (
    input  clk,
    input  rst,
    input  data,
    output reg flag
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] cur, nxt;

    always @(posedge clk or negedge rst) begin
        if (!rst) cur <= S0;
        else      cur <= nxt;
    end

    always @(*) begin
        case (cur)
            S0:      nxt = data ? S1 : S0;
            S1:      nxt = data ? S2 : S1;
            S2:      nxt = data ? S3 : S2;
            S3:      nxt = data ? S4 : S3;
            S4:      nxt = data ? S1 : S0;
            default: nxt = S0;
        endcase
    end

    always @(*) begin
        if (cur === 3'bxxx) flag = 1'bx;
        else flag = (cur == S4);
    end
endmodule
