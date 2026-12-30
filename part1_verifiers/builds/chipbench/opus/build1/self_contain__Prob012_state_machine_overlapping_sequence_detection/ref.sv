// Reference: overlapping 1011 detector, Moore FSM; flag registered from (state == ACCEPT):
// the edge sampling the last '1' enters ACCEPT, the following edge raises flag for one cycle.
// Active-low reset (the testbench does not compare outputs while rst is low).
module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    localparam S_IDLE = 3'd0, S_1 = 3'd1, S_10 = 3'd2, S_101 = 3'd3, S_1011 = 3'd4;
    reg [2:0] st;
    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            st <= S_IDLE; flag <= 1'b0;
        end else begin
            flag <= (st == S_1011);
            case (st)
                S_IDLE:  st <= data ? S_1   : S_IDLE;
                S_1:     st <= data ? S_1   : S_10;
                S_10:    st <= data ? S_101 : S_IDLE;
                S_101:   st <= data ? S_1011: S_10;
                default: st <= data ? S_1   : S_10;     // S_1011
            endcase
        end
    end
endmodule
