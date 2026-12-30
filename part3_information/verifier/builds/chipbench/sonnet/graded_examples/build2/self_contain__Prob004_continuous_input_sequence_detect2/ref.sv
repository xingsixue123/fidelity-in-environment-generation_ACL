// Reference: Moore FSM detecting 0110 on the valid bits, dedicated accept state ACC, match = (state==ACC) gated by rst_n.
//  S0 -(0)-> S1; S1 -(1)-> S2, -(0)-> S1; S2 -(1)-> S3, -(0)-> S1; S3 -(0)-> ACC, -(1)-> S0
//  data_valid=0 : state is held (bit ignored), except in ACC where detection restarts from scratch (-> S0)
//  ACC: valid & 0 -> S1, valid & 1 -> S0 (detections do not overlap: the accepted 0 is not reused)
// Asynchronous active-low reset to S0; match is combinational from the state only, 0 while rst_n is low.
module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    localparam [2:0] S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, ACC = 3'd4;
    reg [2:0] st;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) st <= S0;
        else if (st == ACC) begin
            if (data_valid && !data) st <= S1;
            else                     st <= S0;
        end else if (data_valid) begin
            case (st)
                S0:      st <= data ? S0 : S1;
                S1:      st <= data ? S2 : S1;
                S2:      st <= data ? S3 : S1;
                S3:      st <= data ? S0 : ACC;
                default: st <= S0;
            endcase
        end
    end
    assign match = rst_n & (st == ACC);
endmodule
