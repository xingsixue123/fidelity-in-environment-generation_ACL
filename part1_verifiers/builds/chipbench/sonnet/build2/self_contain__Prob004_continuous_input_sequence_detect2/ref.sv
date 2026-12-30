// Reference: Moore FSM detecting "0110" among the VALID data bits (data_valid=1); invalid cycles are ignored
// (state held), except in the accept state, where an invalid cycle sends the machine back to idle.
// match = (state == ACCEPT) and is 0 while rst_n is low. Detections do not overlap: ACCEPT behaves like IDLE for the next input.
// (Reference uses an asynchronous reset; testbench never relies on that: reset is always held across >= 1 edge.)
module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    localparam [2:0] IDLE = 3'd0, GOT0 = 3'd1, GOT01 = 3'd2, GOT011 = 3'd3, ACCEPT = 3'd4;
    reg [2:0] st;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) st <= IDLE;
        else begin
            case (st)
                IDLE, ACCEPT: begin
                    if (data_valid) st <= data ? IDLE : GOT0;
                    else            st <= IDLE;
                end
                GOT0: begin
                    if (data_valid) st <= data ? GOT01 : GOT0;
                end
                GOT01: begin
                    if (data_valid) st <= data ? GOT011 : GOT0;
                end
                GOT011: begin
                    if (data_valid) st <= data ? IDLE : ACCEPT;
                end
                default: st <= IDLE;
            endcase
        end
    end

    assign match = rst_n && (st == ACCEPT);
endmodule
