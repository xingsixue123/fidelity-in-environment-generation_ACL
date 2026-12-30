// Reference model: Moore FSM S0..S4 (advance on data=1 up to S4, S4 -> S1 on 1 / S0 on 0, others hold on 0).
// flag = 1 exactly in S4. rst is an asynchronous active-low reset to S0.
module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    reg [2:0] cs, ns;

    always @(posedge clk or negedge rst) begin
        if (!rst) cs <= 3'd0;
        else      cs <= ns;
    end

    always @* begin
        case (cs)
            3'd0:    ns = data ? 3'd1 : 3'd0;
            3'd1:    ns = data ? 3'd2 : 3'd1;
            3'd2:    ns = data ? 3'd3 : 3'd2;
            3'd3:    ns = data ? 3'd4 : 3'd3;
            3'd4:    ns = data ? 3'd1 : 3'd0;
            default: ns = 3'd0;
        endcase
    end

    always @* flag = rst & (cs == 3'd4);
endmodule
