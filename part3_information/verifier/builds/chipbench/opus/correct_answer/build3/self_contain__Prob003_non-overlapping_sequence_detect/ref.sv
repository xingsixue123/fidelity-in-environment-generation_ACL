// Reference model: non-overlapping 6-bit group check for 011100 (first bit of a group = first bit after
// reset release). Moore outputs: after the edge that receives a group's 6th bit, exactly one of
// match / not_match is 1 for one cycle; both are 0 while rst_n is low (asynchronous reset).
module RefModule (
    input      clk,
    input      rst_n,
    input      data,
    output reg match,
    output reg not_match
);
    localparam [5:0] PAT = 6'b011100;
    reg [2:0] cnt;    // bits of the current group received (6 = group complete)
    reg       err;    // a bit of the current group differed from the pattern
    wire [2:0] pos = (cnt == 3'd6) ? 3'd0 : cnt;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 3'd0; err <= 1'b0;
        end else begin
            cnt <= pos + 3'd1;
            err <= ((pos == 3'd0) ? 1'b0 : err) | (data != PAT[3'd5 - pos]);
        end
    end
    always @* begin
        match     = rst_n && (cnt == 3'd6) && !err;
        not_match = rst_n && (cnt == 3'd6) &&  err;
    end
endmodule
