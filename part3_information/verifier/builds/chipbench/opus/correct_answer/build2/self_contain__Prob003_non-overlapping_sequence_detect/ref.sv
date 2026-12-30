module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire data,
    output reg  match,
    output reg  not_match
);
    // Non-overlapping groups of 6 bits, the first group starting with the first
    // clock edge after reset release. State: number of bits of the current group
    // already received (6 = group complete) and whether any bit differed.
    localparam [5:0] PAT = 6'b011100;     // first bit received = PAT[5]
    reg [2:0] cnt;
    reg       bad;
    wire [2:0] idx      = (cnt == 3'd6) ? 3'd0 : cnt;   // index of the bit being received
    wire       expected = PAT[3'd5 - idx];
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt <= 3'd0;
            bad <= 1'b0;
        end else begin
            cnt <= idx + 3'd1;
            bad <= (idx == 3'd0) ? (data != expected) : (bad | (data != expected));
        end
    end
    // Moore outputs (state only), forced to 0 while rst_n is low
    always @(*) begin
        match     = rst_n && (cnt == 3'd6) && !bad;
        not_match = rst_n && (cnt == 3'd6) &&  bad;
    end
endmodule
