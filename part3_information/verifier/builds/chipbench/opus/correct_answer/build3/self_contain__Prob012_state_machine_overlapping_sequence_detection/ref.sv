// Reference model: overlapping 1011 detector, Moore FSM with registered flag.
// States: 0 none, 1 "1", 2 "10", 3 "101", 4 "1011" (accept). The edge that completes 1011 enters state 4;
// flag is 1 during the cycle after the following edge (flag <= state==4). From state 4 the next bit continues
// overlapping detection ("1" -> state 1, "0" -> state 2). rst is active low (sync/async not specified).
module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    reg [2:0] s;
    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            s <= 3'd0; flag <= 1'b0;
        end else begin
            flag <= (s == 3'd4);
            case (s)
                3'd0: s <= data ? 3'd1 : 3'd0;
                3'd1: s <= data ? 3'd1 : 3'd2;
                3'd2: s <= data ? 3'd3 : 3'd0;
                3'd3: s <= data ? 3'd4 : 3'd2;
                3'd4: s <= data ? 3'd1 : 3'd2;
                default: s <= 3'd0;
            endcase
        end
    end
endmodule
