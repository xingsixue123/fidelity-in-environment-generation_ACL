// Moore FSM detecting 1011 (overlapping); accept state registered once more into flag.
// rst: active low (the prompt does not say whether sync or async; the testbench accepts both).
module RefModule (
    input  clk,
    input  rst,
    input  data,
    output reg flag
);
    localparam [2:0] S0 = 3'd0,   // nothing
                     S1 = 3'd1,   // 1
                     S2 = 3'd2,   // 10
                     S3 = 3'd3,   // 101
                     S4 = 3'd4;   // 1011 (accept)
    reg [2:0] state, nstate;

    always @* begin
        case (state)
            S0:      nstate = data ? S1 : S0;
            S1:      nstate = data ? S1 : S2;
            S2:      nstate = data ? S3 : S0;
            S3:      nstate = data ? S4 : S2;
            S4:      nstate = data ? S1 : S2;   // overlap: last 1 starts a new match, "10" suffix after a 0
            default: nstate = S0;
        endcase
    end

    always @(posedge clk) begin
        if (!rst) begin
            state <= S0;
            flag  <= 1'b0;
        end else begin
            state <= nstate;
            flag  <= (state == S4);
        end
    end
endmodule
