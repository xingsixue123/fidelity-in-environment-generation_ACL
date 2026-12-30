// Reference: accumulate 4 accepted inputs, valid/ready on both sides, no bubbles.
// ready_a = !(valid_b && !ready_b) (combinational). Input accepted at an edge with valid_a & ready_a.
// data_out = running sum, updated at every accepted input; the 1st input of a group restarts it.
// valid_b set at the edge accepting the 4th input, cleared at an edge with valid_b & ready_b.
module RefModule (
    input            clk,
    input            rst_n,
    input      [7:0] data_in,
    input            valid_a,
    input            ready_b,
    output           ready_a,
    output reg       valid_b,
    output reg [9:0] data_out
);
    reg [1:0] cnt;
    assign ready_a = ~valid_b | ready_b;
    wire acc = valid_a & ready_a;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 2'd0; valid_b <= 1'b0; data_out <= 10'd0;
        end else begin
            if (acc) begin
                cnt <= cnt + 2'd1;
                data_out <= (cnt == 2'd0) ? {2'b00, data_in} : data_out + {2'b00, data_in};
            end
            if (acc && cnt == 2'd3) valid_b <= 1'b1;
            else if (valid_b && ready_b) valid_b <= 1'b0;
        end
    end
endmodule
