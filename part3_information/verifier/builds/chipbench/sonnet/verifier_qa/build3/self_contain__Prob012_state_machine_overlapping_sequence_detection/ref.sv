module RefModule (
    input      clk,
    input      rst,      // active low, asynchronous
    input      data,
    output reg flag
);
    // Moore FSM detecting 1011 with overlap. flag is a registered copy of "state == accept",
    // so flag is high for exactly one cycle, two register stages after the completing input bit.
    localparam [2:0] S0 = 3'd0,   // no progress
                     S1 = 3'd1,   // "1"
                     S2 = 3'd2,   // "10"
                     S3 = 3'd3,   // "101"
                     S4 = 3'd4;   // "1011" accepted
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
                S4: state <= data ? S1 : S2;
                default: state <= S0;
            endcase
        end
    end
endmodule
