// Reference model: overlapping "1011" sequence detector (Moore FSM, registered flag).
// State = longest suffix of the input history that is a prefix of 1011:
//   S0 none, S1 "1", S2 "10", S3 "101", S4 "1011" (accept).
// The FSM enters S4 on the clock edge that samples the last bit of 1011; flag is a register
// loaded from (state==S4) so it goes high on the NEXT clock edge, for exactly one cycle
// (two register stages from the completing input bit). The accept state also consumes the
// next bit (overlap: S4 -d=1-> S1, S4 -d=0-> S2).
// rst is active low and clears the FSM and flag (modelled asynchronous; the testbench only
// checks places where synchronous and asynchronous implementations agree).
module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] state;
    reg [2:0] nxt;

    always @(*) begin
        case (state)
            S0:      nxt = data ? S1 : S0;
            S1:      nxt = data ? S1 : S2;
            S2:      nxt = data ? S3 : S0;
            S3:      nxt = data ? S4 : S2;
            S4:      nxt = data ? S1 : S2;
            default: nxt = S0;
        endcase
    end

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            state <= S0;
            flag  <= 1'b0;
        end else begin
            state <= nxt;
            flag  <= (state == S4);
        end
    end
endmodule
