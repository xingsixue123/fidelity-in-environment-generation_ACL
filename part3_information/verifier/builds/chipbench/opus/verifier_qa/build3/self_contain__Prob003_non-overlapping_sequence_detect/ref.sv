// Reference: non-overlapping detection of 011100 in consecutive 6-bit groups.
// Every rising edge with rst_n high samples one bit. After the edge that samples
// the 6th bit of a group, exactly one of match / not_match is 1 for one cycle
// (Moore outputs of the current state). Both are 0 while rst_n is low.
module RefModule (
    input      clk,
    input      rst_n,
    input      data,
    output reg match,
    output reg not_match
);
    localparam [5:0] PAT = 6'b011100;   // first received bit is PAT[5]
    reg [2:0] cnt;   // bits of the current group already received (0..6)
    reg       ok;    // all received bits of the group matched so far

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 3'd0;
            ok  <= 1'b0;
        end else if (cnt == 3'd6 || cnt == 3'd0) begin
            cnt <= 3'd1;
            ok  <= (data == PAT[5]);
        end else begin
            cnt <= cnt + 3'd1;
            ok  <= ok && (data == PAT[3'd5 - cnt]);
        end
    end

    always @(*) begin
        if (!rst_n) begin
            match     = 1'b0;
            not_match = 1'b0;
        end else begin
            match     = (cnt == 3'd6) &&  ok;
            not_match = (cnt == 3'd6) && !ok;
        end
    end
endmodule
