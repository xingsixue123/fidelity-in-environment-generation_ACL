// Reference model: overlapping "1011" detector. Moore FSM (S4 = accept state, entered on the edge that
// completes the pattern); flag is a registered copy "state == S4", i.e. it is high for one cycle,
// starting one edge after the accept state was entered.
module RefModule (
    input      clk,
    input      rst,        // active low
    input      data,
    output reg flag
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] state;

    always @(posedge clk or negedge rst) begin
        if (!rst) begin
            state <= S0;
            flag  <= 1'b0;
        end else begin
            flag <= (state == S4);
            case (state)
                S0: state <= data ? S1 : S0;
                S1: state <= data ? S1 : S2;
                S2: state <= data ? S3 : S0;
                S3: state <= data ? S4 : S2;
                S4: state <= data ? S1 : S2;      // overlap: the last '1' of 1011 may start the next match
                default: state <= S0;
            endcase
        end
    end
endmodule
