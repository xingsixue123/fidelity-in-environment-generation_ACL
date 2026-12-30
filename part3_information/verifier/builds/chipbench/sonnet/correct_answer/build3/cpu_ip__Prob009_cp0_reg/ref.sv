// Reference model of the CP0 register file (COUNT 9, COMPARE 11, STATUS 12, CAUSE 13, EPC 14, PRId 15, Config 16).
// All state is registered on the rising clock edge; reset (rst=1 at an edge) loads the default values;
// data_o is a combinational read of the register selected by raddr_i and is 0 while rst is high.
// Corners the prompt does not fix (writable CAUSE bits, simultaneous write/exception to the same register,
// unmapped read addresses) are implemented in the customary way (CAUSE bits 9:8, 23, 22 writable) but are
// kept out of the comparison by the testbench.
module RefModule(
  input         clk,
  input         rst,
  input         we_i,
  input  [4:0]  waddr_i,
  input  [4:0]  raddr_i,
  input  [31:0] data_i,
  input  [31:0] excepttype_i,
  input  [5:0]  int_i,
  input  [31:0] current_inst_addr_i,
  input         is_in_delayslot_i,
  output reg [31:0] data_o,
  output reg [31:0] count_o,
  output reg [31:0] compare_o,
  output reg [31:0] status_o,
  output reg [31:0] cause_o,
  output reg [31:0] epc_o,
  output reg [31:0] config_o,
  output reg [31:0] prid_o,
  output reg        timer_int_o
);
  localparam [4:0] R_COUNT = 5'd9, R_COMPARE = 5'd11, R_STATUS = 5'd12, R_CAUSE = 5'd13,
                   R_EPC = 5'd14, R_PRID = 5'd15, R_CONFIG = 5'd16;

  // next-state temporaries
  reg [31:0] n_count, n_compare, n_status, n_cause, n_epc;
  reg        n_timer;
  reg [4:0]  code;
  reg        is_exc;

  always @(posedge clk) begin
    if (rst) begin
      count_o     <= 32'd0;
      compare_o   <= 32'd0;
      status_o    <= 32'h1000_0000;
      cause_o     <= 32'd0;
      epc_o       <= 32'd0;
      config_o    <= 32'h0000_8000;
      prid_o      <= 32'h004C_0102;
      timer_int_o <= 1'b0;
    end else begin
      n_count   = count_o + 32'd1;
      n_compare = compare_o;
      n_status  = status_o;
      n_cause   = cause_o;
      n_epc     = epc_o;
      n_timer   = timer_int_o;

      // hardware interrupt lines go to Cause.IP[7:2]
      n_cause[15:10] = int_i;

      // timer: compare must be non-zero and match the (pre-edge) count
      if (compare_o != 32'd0 && count_o == compare_o)
        n_timer = 1'b1;

      // register write port
      if (we_i) begin
        case (waddr_i)
          R_COUNT:   n_count = data_i;
          R_COMPARE: begin n_compare = data_i; n_timer = 1'b0; end
          R_STATUS:  n_status = data_i;
          R_CAUSE:   begin n_cause[9:8] = data_i[9:8]; n_cause[23:22] = data_i[23:22]; end
          R_EPC:     n_epc = data_i;
          default: ;
        endcase
      end

      // exceptions / ERET
      is_exc = 1'b1;
      case (excepttype_i)
        32'h1:  code = 5'd0;
        32'h8:  code = 5'd8;
        32'ha:  code = 5'd10;
        32'hc:  code = 5'd12;
        32'hd:  code = 5'd13;
        default: begin code = 5'd0; is_exc = 1'b0; end
      endcase
      if (is_exc) begin
        n_status[1]   = 1'b1;
        n_cause[6:2]  = code;
        if (excepttype_i == 32'h1 || status_o[1] == 1'b0) begin
          n_cause[31] = is_in_delayslot_i;
          n_epc       = is_in_delayslot_i ? (current_inst_addr_i - 32'd4) : current_inst_addr_i;
        end
      end else if (excepttype_i == 32'he) begin
        n_status[1] = 1'b0;
      end

      count_o     <= n_count;
      compare_o   <= n_compare;
      status_o    <= n_status;
      cause_o     <= n_cause;
      epc_o       <= n_epc;
      timer_int_o <= n_timer;
    end
  end

  always @* begin
    data_o = 32'd0;
    if (!rst) begin
      case (raddr_i)
        R_COUNT:   data_o = count_o;
        R_COMPARE: data_o = compare_o;
        R_STATUS:  data_o = status_o;
        R_CAUSE:   data_o = cause_o;
        R_EPC:     data_o = epc_o;
        R_PRID:    data_o = prid_o;
        R_CONFIG:  data_o = config_o;
        default:   data_o = 32'd0;
      endcase
    end
  end
endmodule
