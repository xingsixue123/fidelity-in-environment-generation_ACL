// Overlapping "1011" detector, Moore FSM; flag is a register that follows "state == accept" by one more clock.
module RefModule (
    input  clk,
    input  rst,      // active low
    input  data,
    output reg flag
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S10 = 3'd2, S101 = 3'd3, S1011 = 3'd4;
    reg [2:0] state;

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            state <= S0;
            flag  <= 1'b0;
        end else begin
            case (state)
                S0:      state <= data ? S1   : S0;
                S1:      state <= data ? S1   : S10;
                S10:     state <= data ? S101 : S0;
                S101:    state <= data ? S1011 : S10;
                S1011:   state <= data ? S1   : S10;   // overlap: the last '1' of 1011 starts the next match
                default: state <= S0;
            endcase
            flag <= (state == S1011);
        end
    end
endmodule
