// Reference: non-overlapping detection of 011100 in 6-bit groups (first group starts with the first
// bit clocked after reset). After the 6th bit of a group is clocked in, exactly one of match /
// not_match is high for one cycle (Moore, from state only); both are 0 while rst_n is low.
module RefModule (
    input      clk,
    input      rst_n,
    input      data,
    output reg match,
    output reg not_match
);
    localparam [5:0] PAT = 6'b011100;   // PAT[5] is the first bit of a group
    reg [2:0] cnt;    // bits received in the current group (0 after reset, 1..6)
    reg       ok;     // all received bits of the group matched so far
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 3'd0;
            ok  <= 1'b0;
        end else if (cnt == 3'd0 || cnt == 3'd6) begin
            cnt <= 3'd1;
            ok  <= (data == PAT[5]);
        end else begin
            cnt <= cnt + 3'd1;
            ok  <= ok && (data == PAT[3'd5 - cnt]);
        end
    end
    always @(*) begin
        match     = rst_n && (cnt == 3'd6) && ok;
        not_match = rst_n && (cnt == 3'd6) && !ok;
    end
endmodule
