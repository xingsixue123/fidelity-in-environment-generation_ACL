// Reference model: 5-state Moore FSM of the specification's table; flag = 1 in S4 only, and 0 whenever rst
// is low. Asynchronous active-low reset to S0.
module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] cs, ns;
    always @(posedge clk or negedge rst) begin
        if (!rst) cs <= S0;
        else      cs <= ns;
    end
    always @* begin
        case (cs)
            S0: ns = data ? S1 : S0;
            S1: ns = data ? S2 : S1;
            S2: ns = data ? S3 : S2;
            S3: ns = data ? S4 : S3;
            S4: ns = data ? S1 : S0;
            default: ns = S0;
        endcase
    end
    always @* flag = rst && (cs == S4);
endmodule
