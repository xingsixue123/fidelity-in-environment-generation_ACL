`default_nettype wire

module RefModule (
    input      clk,
    input      rst_n,
    input      data,
    output reg match,
    output reg not_match
);
    localparam logic [5:0] PAT = 6'b011100;   // PAT[5] is the first bit of a group

    reg [2:0] cnt;   // bits of the current group already received (6 = group complete)
    reg       ok;    // all received bits of the current group matched so far

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 3'd0;
            ok  <= 1'b1;
        end else if (cnt == 3'd0 || cnt == 3'd6) begin   // first bit of a new group
            cnt <= 3'd1;
            ok  <= (data == PAT[5]);
        end else begin
            cnt <= cnt + 3'd1;
            ok  <= ok & (data == PAT[3'd5 - cnt]);
        end
    end

    // Moore outputs, forced low while rst_n is low
    always @(*) begin
        match     = rst_n && (cnt == 3'd6) &&  ok;
        not_match = rst_n && (cnt == 3'd6) && !ok;
    end
endmodule
