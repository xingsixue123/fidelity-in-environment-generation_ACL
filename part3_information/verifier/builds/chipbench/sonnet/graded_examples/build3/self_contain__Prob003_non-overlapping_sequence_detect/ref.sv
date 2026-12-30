module RefModule(
  input      clk,
  input      rst_n,
  input      data,
  output reg match,
  output reg not_match
);
  localparam [5:0] PAT = 6'b011100;   // first received bit is the leftmost

  reg [2:0] pos;    // index (0..5) of the bit of the current group that the next clock edge receives
  reg       err;    // some bit of the current / just completed group differed from PAT
  reg       done;   // the previous clock edge received the 6th bit of a group

  wire bad     = (data != PAT[3'd5 - pos]);
  wire err_new = ((pos == 3'd0) ? 1'b0 : err) | bad;

  always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      pos  <= 3'd0;
      err  <= 1'b0;
      done <= 1'b0;
    end else begin
      err  <= err_new;
      done <= (pos == 3'd5);
      pos  <= (pos == 3'd5) ? 3'd0 : pos + 3'd1;
    end
  end

  // Moore outputs: functions of the registered state only (and rst_n)
  always @(*) begin
    match     = rst_n &  done & ~err;
    not_match = rst_n &  done &  err;
  end
endmodule
