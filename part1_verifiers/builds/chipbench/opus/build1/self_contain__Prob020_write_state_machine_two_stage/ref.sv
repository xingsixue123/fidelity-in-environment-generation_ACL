// Reference: 5-state Moore FSM, asynchronous active-low reset to S0; flag = (state == S4)
// (combinational from the state, hence 0 while rst is low).
module RefModule (
    input      clk,
    input      rst,
    input      data,
    output reg flag
);
    localparam S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] st, nst;
    always @(posedge clk or negedge rst) begin
        if (!rst) st <= S0;
        else      st <= nst;
    end
    always @(*) begin
        case (st)
            S0: nst = data ? S1 : S0;
            S1: nst = data ? S2 : S1;
            S2: nst = data ? S3 : S2;
            S3: nst = data ? S4 : S3;
            default: nst = data ? S1 : S0;
        endcase
        flag = (st == S4);
    end
endmodule
