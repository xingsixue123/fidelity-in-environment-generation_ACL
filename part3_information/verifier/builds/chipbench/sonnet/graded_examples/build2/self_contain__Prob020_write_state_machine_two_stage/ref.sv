// Reference: two-stage Moore FSM with states S0..S4 (data=1 advances S0->S1->S2->S3->S4, data=0 holds in S1/S2/S3 and S0;
// S4: data=1 -> S1, data=0 -> S0). flag = (state == S4), combinational from the state only, so flag is 1 in the cycle
// after the edge that entered S4. rst is an asynchronous active-low reset to S0 (flag reads 0 whenever rst is low).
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

    always @(*) begin
        case (cs)
            S0:      ns = data ? S1 : S0;
            S1:      ns = data ? S2 : S1;
            S2:      ns = data ? S3 : S2;
            S3:      ns = data ? S4 : S3;
            S4:      ns = data ? S1 : S0;
            default: ns = S0;
        endcase
    end

    always @(*) begin
        flag = (cs == S4);
    end
endmodule
